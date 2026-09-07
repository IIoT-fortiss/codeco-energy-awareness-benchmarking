# SPDX-FileCopyrightText: 2023 fortiss GmbH
# SPDX-License-Identifier: Apache-2.0
# SPDX-FileContributor: Dalal Ali, fortiss

# chmod -R 777 .
# ./delete-controller.sh

# Delete the all deployments
kubectl delete -f ca_controller/ca-controller-deployment.yaml
kubectl delete -f ca_controller/ca-role-binding.yaml
kubectl delete -f ca_controller/ca-role.yaml
kubectl delete -f ca_controller/ca-crd.yaml
