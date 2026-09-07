# SPDX-FileCopyrightText: 2023 fortiss GmbH
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileContributor: Dalal Ali, fortiss


## ca-component.py has as input the CODECO Application Model performance_profile and generates as output an aggregated value 
## for that profile, for each node, based on CODECO NetMA, MDM, ACM parameters being monitored.

import time
from kubernetes import client, config
from CA_Extractor import get_metrics
import csv
from datetime import datetime


# Load K8s configuration
config.load_kube_config()
#config.load_incluster_config()
ca_api= client.CustomObjectsApi()

version= "v1"
group = "codeco.com"


class Node:
    def __init__(self, name,node_cpu, node_mem, node_energy,node_net_energy, node_net_failure, node_failure,congestion,node_degree,ebw,ibw):
      
     # CA Parameters of the Node:
        self.name = name

     ## Compute Parameters:   
        self.node_cpu = node_cpu
        self.node_mem = node_mem
        self.node_energy = node_energy
        self.node_net_energy = node_net_energy # aggregated for all links of a node

     ## Network Parameters: 
     ## @TODO obtain all parameters from NetMA CRDs
        self.node_net_failure = node_net_failure # aggregated for all links of a node
        self.node_failure= node_failure
        self.congestion = congestion
        self.node_degree = node_degree
        self.ebw = ebw 
        self.ibw = abs (ibw) # dummy value might be negative
   



class ContextAwareness:
    def __init__(self, nodes):
        self.nodes = nodes

 #currently an example for 2 feasible performance_profiles
 # @TODO: read directly the CODECO Application Model to get the target performance profiles provided by the user DEV
    def compute_costs(self, performance_profile):
        for node in self.nodes:
           print("max")
           print(node.node_cpu)

        # Normalize the attributes to be between 0 and 1
        # @TODO: has to be revised, as the max values will vary from round to round
        node_cpu_max           = max([node.node_cpu for node in self.nodes])
        node_mem_max           = max([node.node_mem for node in self.nodes])
        node_energy_max           = max([node.node_energy for node in self.nodes])
        node_net_energy_max       = max([node.node_net_energy for node in self.nodes])
        ebw_max              = max([node.ebw for node in self.nodes])
        ibw_max              = max([node.ibw for node in self.nodes])
        node_failure_max     = max([node.node_failure for node in self.nodes]) 
        node_net_failure_max = max([node.node_net_failure for node in self.nodes]) 
        node_degree_max = max([node.node_degree for node in self.nodes])

        # To avoid dividing by null values later on
        
        if node_cpu_max == 0: node_cpu_max =0.0001
        if node_mem_max == 0: node_mem_max =0.0001
        if node_energy_max == 0: node_energy_max =0.0001
        if node_net_energy_max == 0: node_net_energy_max =0.0001
        if ebw_max == 0: ebw_max =0.0001
        if ibw_max == 0: ibw_max =0.0001
        if node_failure_max == 0: node_failure_max =0.0001
        if node_net_failure_max == 0: node_net_failure_max =0.0001
        if node_degree_max == 0: node_degree_max =0.0001
    
            

        # On a first step, metric values are normalized:
        norm_nodes = []
        norm_node= {}

        for node in self.nodes:
          # @TODO: add all parameters monitored  in CODECO
            
            norm_node ["node_name"]= node.name
            norm_node["node_cpu"]= node.node_cpu / node_cpu_max
            norm_node["node_mem"]= node.node_mem / node_mem_max                        
            norm_node["node_energy"]= node.node_energy / node_energy_max
            norm_node["node_net_energy"]= node.node_net_energy/ node_net_energy_max
            norm_node["ebw"]= node.ebw / ebw_max
            norm_node["ibw"]= node.ibw / ibw_max
            norm_node["node_net_failure"]= node.node_net_failure / node_net_failure_max
            norm_node["node_failure"]= node.node_failure / node_failure_max
            norm_node["node_degree"]=node.node_degree / node_degree_max

            if norm_node["node_cpu"] == 0: norm_node["node_cpu"] =0.000001
            if norm_node["node_mem"] == 0: norm_node["node_mem"] =0.000001
            if norm_node["node_energy"] == 0: norm_node["node_energy"] =0.000001
            if norm_node["ebw"] == 0: norm_node["ebw"] =0.000001
            if  norm_node["node_failure"] == 0: norm_node["ibw"] =0.000001
            if norm_node["node_net_failure"]== 0: norm_node["node_net_failure"] =0.000001
            if norm_node["node_failure"] == 0: norm_node["node_failure"]=0.000001
            if norm_node["node_degree"] == 0: norm_node["node_degree"] =0.000001
            norm_nodes.append(norm_node)
            norm_node= {} #reset

        #print("Norm Nodes Metrics")
        #print (norm_nodes)


        # define attributes weights:
        #For performance_profile == "Greenness": # as all weights are equal, we do not consider this in this stage
        energy_weight = 1
        bandwidth_weight = 1

        #For performance_profile == "Resilience": # as all weights are equal, we do not consider this in this stage
        bandwidth_weight = 1
        Failure_weight = 1
        Congestion_weight= 1
        Degree_weight =1

     #Profiles costs computation: The lower the cost, the better alignement with the desired two profiles
        
        #1. Example for Greenness cost: The purpose is to select nodes that can contribute to achieve an infrastructure (for an application group) that has the least energy expenditure with lowest possible costs.       
        ## Greenness: greeness_cost(n)= node_energy(n)* node_net_energy(n), where n is a suitable node and available_bandwidth(n) is the sum of available bandwidth on egress links.
        ## Rationale: the lower the node energy expenditure and its associated links ; the lower is the node greenness cost.

        Costs_G = [] 
        for node in norm_nodes:
            print (node["node_cpu"] )
            node_greenness_cost = (node["node_energy"] / (node["node_cpu"] ) )
            Costs_G.append(node_greenness_cost) #list of nodes costs

        print( Costs_G)

        #2. Example for resilience cost: Focuses on the selection of nodes that will maximize the resilience of the infrastructure with lowest possible costs.
        ## Resilience: resilience_cost(n)=node_net_failure*sum_link_failure*1/node_degree
        ## Rationale: the lower the number of failures of a node and it associated links; the higher the node_degree; the lower is the resilience costs of the node
        Costs_R = []
        for node in norm_nodes:
            cost = (node["node_net_failure"] * node["node_failure"]) / (node['node_degree']) 
            Costs_R.append (cost) #list of nodes costs
  
        # Cost Linear normalization (“Max-Min”) and scaling to be between 0 and 100:
        Greenness_Sort= []
        Resilience_Sort=[]
        ProfilesCosts=[]
        row = {}
        for i, node in enumerate (norm_nodes) :
               
         ## Greenness Costs Norm:
            if max (Costs_G) ==  min (Costs_G): 
                 NormCost = 100 * (Costs_G[i])
            else: 
                 NormCost = 100 * ((Costs_G[i]- min (Costs_G)) / (  max (Costs_G)- min (Costs_G)) ) 
            row["node_name"]= node["node_name"]
            row["Greennness_Cost"]= NormCost
            Greenness_Sort.append((node["node_name"],NormCost))  

         ## Resilience Costs Norm:
            if max (Costs_R) ==  min (Costs_R): 
                 NormCost = 100 * (Costs_R[i])
            else: 
                 NormCost = 100 * ((Costs_R[i]- min (Costs_R)) / (max (Costs_R)- min (Costs_R))) 
            
            row["Resilience_Cost"]= NormCost
            Resilience_Sort.append((node["node_name"], NormCost)) 
            ProfilesCosts.append(row)
            row={}   
      

     
        return ProfilesCosts



time.sleep(5)
while True: 
     # Input: Cluster Status Paramters:
     ## Dynamic Cluster Metrics Parameters: based on CRDs of other CODECO components in an active cluster
     cluster =[]
     nodes = get_metrics() # metrics are fetched from the synthetic data generator:
     nodes_list=[]
     for node, metrics in nodes.items():
        print (((metrics["cpu"])))
        if metrics["cpu"] != "NaN" :
         print(node)
         nodes_list.append(node)
         # Node (node_name, node_energy, node_net_energy, node_net_failure, node_failure,congestion,node_degree,ebw,ibw):
         # congestion metric is not available yet, so zero is allotted instead. 
         # @TODO: append all available metrics
         cluster.append(Node(node,float(metrics["cpu"]),float(metrics["mem"]), float(metrics["node_energy"]), float(metrics["node_net_energy"]) ,float(metrics["node_net_failure"]), float(metrics["node_failure"]), 0,float (metrics["node_degree"]), float(metrics["ebw"]), float(metrics["ibw"])))
        else:
            print ("no")





     CA = ContextAwareness(cluster)

     # Profile specifed in application request:
     # current example is static; @TODO read selected profile(s) from the ApplicationModel file
     Profile = "Greenness"
     ranking = CA.compute_costs(Profile)

     print(' \nProfiles Costs For The Cluster: \n')
     print(' {:<13} {:<25} {:<20}'.format('Name', 'Greennness_Cost', 'Resilience_Cost'))

     for i, node in enumerate(ranking):
         print(' {:<13} {:<25} {:<20}'.format(node["node_name"], node["Greennness_Cost"], node["Resilience_Cost"]))

    # CA's CRD generation :
     cost_list = {}
     score_list_g = {}
     score_list_r = {}

     # greennes_cost:
     for node in ranking:
         score_list_g [node["node_name"]]= node["Greennness_Cost"]
     # resilience_cost:
     for node in ranking:
         score_list_r [node["node_name"]]= node["Resilience_Cost"]   

     def fetch_CA(node_name):
         return {
                  "greenness_cost" : score_list_g[node_name],
                  "resilience_cost" : score_list_r[node_name] }
     
     
     # Extract list of cluster nodes:
     cluster_api = client.CoreV1Api()
     nodes = cluster_api.list_node().items
     ready_nodes = []
     for node in nodes:
         for condition in node.status.conditions:
            if condition.type == "Ready" and condition.status == "True":
               ready_nodes.append(node)
               break

     for node in nodes_list:
         #node_name = node.metadata.name
         node_name= node
         answer =  (fetch_CA(node_name))

         # Define the name of cr w.r.t node name:
         cr_name = f"{node_name}-object"
            
         # Define the CR object body:
         cr_body = { 
          "apiVersion": f"{group}/{version}",
          "kind": "CA",
          "metadata": {"name": cr_name, "namespace": "default"},
          "spec": {
          "node_name": node_name,
         # "node_cost" : (answer["cost"]),
          "greenness_cost" : (answer["greenness_cost"]),
          "resilience_cost": (answer["resilience_cost"]) } }
            
         # Try to create or patch the CR object
         try:
             ca_api.create_namespaced_custom_object(
             group="codeco.com",
             version="v1",
             namespace= "default",
             plural="cas",
             body=cr_body,)
              
         except client.rest.ApiException as e:
             if e.status == 409:
                 # pathing (in case object exists)
                 ca_api.patch_namespaced_custom_object(
                 group="codeco.com",
                 version="v1",
                 namespace= "default",
                 plural="cas",
                 name=cr_name,
                 body=cr_body,)

             else:
                 print(f"Error creating/patching CR object '{cr_name}': {e}")
             
     print (" \ncrd updated")

     time.sleep(0.5)
