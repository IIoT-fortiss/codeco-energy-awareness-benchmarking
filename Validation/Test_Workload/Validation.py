import csv
import time
import sys
from datetime import datetime
from kubernetes import client, config
import subprocess
from utility import *


""" Mode Check """
# Check if mode is write or append
if len(sys.argv) != 2:
    print("Usage: python validation.py mode=<mode>")
    sys.exit(1)
elif not sys.argv[1].startswith("mode="):
    print("Usage: python validation.py mode=<mode>")
    sys.exit(1)
else:
    mode = sys.argv[1].split("=")[1]
    if mode != "energy" and mode != "cost" and mode != "k8s":
        print("Error: Mode can only be ca or k8s")
        sys.exit(1)




""" Staging Cluster Preparation """

# Specify the label selector
label_selector = "env=pdlc"

# Get the list of node names with the specified label
keys_to_keep = get_nodes_with_label(label_selector)

# Print the node names
print("Nodes with label 'env=pdlc':", keys_to_keep)

# Delete existing deployments
delete_deploy("matrix-multiplier-med-test")

""" Staging Cluster Load Setup """
print ('Start with sending load to staging pods :')



# Check and kill any existing processes for Pre-loaded (previous instances of the load)
cmd = "ps aux | grep Pre-loaded "
process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
output, error = process.communicate()

if process.returncode == 0:
    # Process output to get PIDs
    lines = output.decode().splitlines()
    for line in lines:
        fields = line.split()
        pid = fields[1]  # Second field is PID
        subprocess.run(["kill", pid])  # Send SIGTERM to terminate process
else:
    print(f"Error: {error.decode()}")


#######################################################
# for pre-loaded pods configuration (only:# Deploy the pre-loaded pods: 
yaml_files = [
    "/home/codeco/PDLC/Vaildation/Test_Workload/pre-loaded.yaml"]

for yaml_file in yaml_files:
    deploy_yaml(yaml_file)

# Wait for the deployment process to complete
time.sleep(100)

# Start JMeter load for pre-loaded pods
cmd = [
    "/home/codeco/PDLC/Vaildation/Test_Workload/apache-jmeter-5.6.3/bin/jmeter",
    "-n",
    "-t",
    "/home/codeco/PDLC/Vaildation/Test_Workload/apache-jmeter-5.6.3/bin/Pre-loaded.jmx"
]

with open('jmeter_pre-loaded_load.log', 'w') as output_file:
    process = subprocess.Popen(cmd, stdout=output_file, stderr=subprocess.STDOUT)

#######################################################



""" Experiment Loop """
Run=0

while (Run<5):

   Run= Run + 1
   print (f"Started a new run #{Run} \n")

   """ Step 1: Initial Measurements """
   # Check and load  processes for Pre-loaded is still running
   cmd = "ps aux | grep Pre-loaded "
   process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
   output, error = process.communicate()
   
   if process.returncode == 0:
       # Process output to get PIDs
       lines = output.decode().splitlines()
       for line in lines:
           fields = line.split()
           pid = fields[1]  # Second field is PID
           #subprocess.run(["kill", pid])  # Send SIGTERM to terminate process
           #print (fields)
   else:
       print(f"Error: {error.decode()}")
       exit(0)

    # Wait for the load to stabilize (8 minutes)
   time.sleep(480)
  
      
   #ENERGY AND COSTS MEASUERMENTS 1:
   # Gather initial metrics for energy, CPU usage, and greenness costs
   metrics= get_metrics()


   # Extract and sort node energy datafor each node
   node_energy_data = {}
   for node, data in metrics.items():
       node_energy_data[node] = round(float(data['node_energy']),5)
   
   nodes_energy=dict(node_energy_data)
   # Filter the dictionary to include only the staging cluster nodes
   filtered_dict = {key: nodes_energy[key] for key in keys_to_keep if key in nodes_energy}
   sorted_nodes_energies1= sorted(filtered_dict.items(), key=lambda x: float(x[1]))
   print (f"nodes energies: after staging apps deployment and with load= {sorted_nodes_energies1}\n")

   # Extract and sort node CPU data   
   node_cpu_data = {}
   for node, data in metrics.items():
       node_cpu_data[node] = round(float(data['cpu']),5)
   
   nodes_cpu=dict(node_cpu_data)
   # Filter the dictionary to include only the staging cluster nodes
   filtered_dict = {key: nodes_cpu[key] for key in keys_to_keep if key in nodes_cpu}
   sorted_nodes_cpu1= sorted(filtered_dict.items(), key=lambda x: float(x[1]))
   print (f"nodes cpu: before staging apps deployment= {sorted_nodes_cpu1}\n")
   
    # Extract and sort node cost data
   node_costs_data = read_node_costs()
   node_costs=dict(node_costs_data)
   # Filter the dictionary to include only the staging cluster nodes
   filtered_dict = {key: node_costs[key] for key in keys_to_keep if key in node_costs}
   sorted_nodes_costs1 = sorted(filtered_dict.items(), key=lambda x: float(x[1]))
   print (f"nodes costs: after staging apps deployment and load= {sorted_nodes_costs1} \n")

   
   """ Deployment of Test Pod """
   if mode == "k8s":  
      # K8s scheduler-based deployment 
      deployment = client.V1Deployment(
          api_version='apps/v1',
          kind='Deployment',
          metadata=client.V1ObjectMeta(name='matrix-multiplier-med-test'),
          spec=client.V1DeploymentSpec(
              replicas=1,
              selector=client.V1LabelSelector(match_labels={'app': 'matrix-multiplier-med-test'}),
              template=client.V1PodTemplateSpec(
                  metadata=client.V1ObjectMeta(labels={'app': 'matrix-multiplier-med-test'}),
                  spec=client.V1PodSpec(
                      containers=[
                          client.V1Container(
                              name='matrix-multiplier-med-test',
                              image='docker.io/dalalali/matrix-multiplier:v0.0.0',
                              image_pull_policy='Always',
                              resources=client.V1ResourceRequirements(
                                  requests={
                                      'cpu': '400m',
                                      'memory': '45Mi'
                                  }
                              )
                          )
                      ],
                      affinity=client.V1Affinity(
                          node_affinity=client.V1NodeAffinity(
                              required_during_scheduling_ignored_during_execution=client.V1NodeSelector(
                                  node_selector_terms=[
                                      client.V1NodeSelectorTerm(
                                          match_expressions=[
                                              client.V1NodeSelectorRequirement(
                                                  key='env',
                                                  operator='In',
                                                  values=['pdlc']
                                              )
                                          ]
                                      )
                                  ]
                              )
                          )
                      ),
                      tolerations=[
                          client.V1Toleration(
                              key='allowed',
                              operator='Equal',
                              value='true',
                              effect='NoSchedule'
                          )
                      ]
                  )
              )
          )
      )
   else: 
     # Custom node selection based on energy or cost
      if mode == "energy":
         ######## DEPEND ON LEAST ENEGRGY ##########
         target_node_name = sorted_nodes_energies1[0][0]

      elif mode == "cost":
         ######## DEPEND ON LEAST COST ##########
         target_node_name = sorted_nodes_costs1[0][0]

      print (f"fit_node = {target_node_name}")
      print(f"Deploying the test app pod on node {target_node_name}; wait time of 1 mintue\n")
      deployment = client.V1Deployment(
          api_version='apps/v1',
          kind='Deployment',
          metadata=client.V1ObjectMeta(name='matrix-multiplier-med-test'),
          spec=client.V1DeploymentSpec(
              replicas=1,
              selector=client.V1LabelSelector(match_labels={'app': 'matrix-multiplier-med-test'}),
              template=client.V1PodTemplateSpec(
                  metadata=client.V1ObjectMeta(labels={'app': 'matrix-multiplier-med-test'}),
                  spec=client.V1PodSpec(
                      containers=[
                          client.V1Container(
                              name='matrix-multiplier-med-test',
                              image='docker.io/dalalali/matrix-multiplier:v0.0.0',
                              resources=client.V1ResourceRequirements(
                                  requests={
                                      'cpu': '400m',  
                                      'memory': '45Mi' 
                                  }, limits={
                                      'cpu': '400m',  
                                      'memory': '45Mi' 
                                  }
                              )
                          )
                      ],
                      node_selector={'kubernetes.io/hostname': target_node_name},
                      tolerations=[
                          client.V1Toleration(
                              key='allowed',
                              operator='Equal',
                              value='true',
                              effect='NoSchedule'
                          )
                      ]
                  )
              )
          ))
         

   
   # Deploy the pod 
   apps_v1 = client.AppsV1Api()
   apps_v1.create_namespaced_deployment(namespace='default', body=deployment)
   
   # Deploy the associated service
   yaml_files = [
           "/home/codeco/PDLC/Vaildation/Test_Workload/test_service.yaml"    ]
   
   for yaml_file in yaml_files:
       deploy_yaml(yaml_file)
   
   # Wait for the deployment process to complete
   time.sleep(100)

   # Verify deployment 
   deployment_name = "matrix-multiplier-med-test"
   namespace = "default"  
   try:
       selected_node_name = get_pod_node_names(deployment_name, namespace)
       print(f"Pods for deployment '{deployment_name}' are running on nodes: {selected_node_name}")
   except RuntimeError as e:
       print(e)
       exit(0)
   

   
   # Start JMeter load for test pod
   print ('Start with sending load to test pod for 8 min:')
   cmd = [
       "/home/codeco/PDLC/Vaildation/Test_Workload/apache-jmeter-5.6.3/bin/jmeter",
       "-n",
       "-t",
       "/home/codeco/PDLC/Vaildation/Test_Workload/apache-jmeter-5.6.3/bin/Test-load.jmx"
   ]
   with open('jmeter_test_load.log', 'w') as output_file:
       process = subprocess.Popen(cmd, stdout=output_file, stderr=subprocess.STDOUT)

   
   # Wait for the load to stabilize (8 minutes)
   time.sleep(480)


   """ Step 3 : Post-Load Measurements """   
   # Gather metrics after deployment   
   metrics= get_metrics()

   # Extract and sort node energy data   node_energy_data = {}
   for node, data in metrics.items():
       node_energy_data[node] = round(float(data['node_energy']),5)
   nodes_energy=dict(node_energy_data)
   filtered_dict = {key: nodes_energy[key] for key in keys_to_keep if key in nodes_energy}
   sorted_nodes_energies3= sorted(filtered_dict.items(), key=lambda x: float(x[1]))
   print (f"nodes energies: after test app deployment with load = {sorted_nodes_energies3}\n")
   
   # Extract and sort node CPU data
   node_cpu_data = {}
   for node, data in metrics.items():
       node_cpu_data[node] = round(float(data['cpu']),5)
   nodes_cpu=dict(node_cpu_data)
   filtered_dict = {key: nodes_cpu[key] for key in keys_to_keep if key in nodes_cpu}
   sorted_nodes_cpu3= sorted(filtered_dict.items(), key=lambda x: float(x[1]))
   print (f"nodes cpu: after test app deployment with load = {sorted_nodes_cpu3}\n")


   # Extract and sort node cost data
   node_costs_data = read_node_costs()
   node_costs=dict(node_costs_data)
   filtered_dict = {key: node_costs[key] for key in keys_to_keep if key in node_costs}
   sorted_nodes_costs3= sorted(filtered_dict.items(), key=lambda x: x[1])
   print (f"nodes costs: after test app deployment with load = {sorted_nodes_costs3} \n")


   """ Storing Results """
   Final = [
       [Run, "Staging cluster: after staging apps deployment, before test pod deployment", dict(sorted_nodes_energies1), dict(sorted_nodes_costs1),dict(sorted_nodes_cpu1),round(sum(float(item[1]) for item in dict(sorted_nodes_energies1).items()),3),round(sum(float(item[1]) for item in dict(sorted_nodes_costs1).items()),3)],
       [Run, "Staging cluster: after test app pod deployment (with load for 8 minutes)", dict(sorted_nodes_energies3), dict(sorted_nodes_costs3),dict(sorted_nodes_cpu3),round(sum(float(item[1]) for item in dict(sorted_nodes_energies3).items()),3),round(sum(float(item[1]) for item in dict(sorted_nodes_costs3).items()),3)],
   ]

   # Specify the CSV file name:
   if mode == "k8s":   

       #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_output_prop_nostagepods.csv'
       #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_output_prop_nopods.csv' #latest with 15rps and so on
       #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_output_prop_c6.csv'
       #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_2_large.csv' #latest with 15rps and so on
       #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_3_3_large.csv' #latest with 15rps and so on
       csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/k8s_vaildation_2_small.csv' #latest with 15rps and so on






       
   elif mode == "energy":   

        csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation(energy)_2_small.csv'
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop_nopods.csv' #latest with 15rps and so on
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(energy)c2.csv'
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(energy)c3.csv'
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(energy)c4.csv'
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(energy)c1_nowait.csv'
        #csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(energy)c6.csv'









   elif mode == "cost":   
        csv_file = '/home/codeco/PDLC/Vaildation/Test_Workload/ca_vaildation_output_prop(cost)_c7.csv'

   
   
   # Open the file in write mode
   with open(csv_file, mode='a', newline='') as file:
       # Define fieldnames
       fieldnames = ['Run', 'Stage', 'Nodes_Energy', 'Node_Costs','Node_CPU', 'Total_Energy','Total_Cost','Fit_Node']
       writer = csv.DictWriter(file, fieldnames=fieldnames)
   
       # Write the header
       writer.writeheader()
       # Flatten and write each entry in the Final list
       for entry in Final:
           run, stage, nodes_energy, nodes_costs, nodes_cpu,total_energy,total_cost = entry
           writer.writerow({
               'Run': run,
               'Stage': stage,
               'Nodes_Energy': ', '.join(f'{k}: {v}' for k, v in nodes_energy.items()),
               'Node_Costs': ', '.join(f'{k}: {v}' for k, v in nodes_costs.items()),
               'Node_CPU': ', '.join(f'{k}: {v}' for k, v in nodes_cpu.items()),
               'Total_Energy':   total_energy,
               'Total_Cost':   total_cost,
               'Fit_Node':  selected_node_name
           })
   
   print(f"Data has been written to {csv_file}")

   """ Cleanup """  
   # Delete the test deployment and associated service
   delete_deploy("matrix-multiplier-med-test")


   # Delete test pod load processes:
   
   cmd = "ps aux | grep Test-load"

   process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
   output, error = process.communicate()
   
   if process.returncode == 0:
       # Process output to get PIDs
       lines = output.decode().splitlines()
       for line in lines:
           fields = line.split()
           pid = fields[1]  # Second field is PID
           subprocess.run(["kill", pid])  # Send SIGTERM to terminate process
   else:
       print(f"Error: {error.decode()}")       

   print (f"Run #{Run} has finished. Clean up done\n")
